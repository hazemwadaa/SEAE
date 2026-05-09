import cv2
import os
import pickle
import pandas as pd
import numpy as np
from datetime import datetime
import face_recognition
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk

# ==========================================
# 1. الإعدادات (Settings)
# ==========================================
EXCEL_FILE = "attendance.xlsx"
FACES_DIR = r"C:\Users\HP\OneDrive\Documents\hazem photo"
ENCODINGS_FILE = "encodings.pkl"

BG_COLOR = "#0f172a"
CARD_COLOR = "#1e293b"
ACCENT_COLOR = "#38bdf8"
TEXT_COLOR = "#f8fafc"
BTN_IN = "#22c55e"
BTN_OUT = "#ef4444"

# ==========================================
# 2. معالجة الصور والتعرف عليها
# ==========================================
known_encodings = []
known_names = []

def load_encodings():
    global known_encodings, known_names
    if not os.path.exists(FACES_DIR): os.makedirs(FACES_DIR)

    if os.path.exists(ENCODINGS_FILE):
        with open(ENCODINGS_FILE, "rb") as f:
            known_encodings, known_names = pickle.load(f)
    else:
        print("جاري تحليل الصور... يرجى الانتظار")
        for file in os.listdir(FACES_DIR):
            if file.lower().endswith(('.png', '.jpg', '.jpeg')):
                path = os.path.join(FACES_DIR, file)
                image = face_recognition.load_image_file(path)
                enc = face_recognition.face_encodings(image)
                if enc:
                    known_encodings.append(enc[0])
                    known_names.append(os.path.splitext(file)[0])
        with open(ENCODINGS_FILE, "wb") as f:
            pickle.dump((known_encodings, known_names), f)

load_encodings()

if not os.path.exists(EXCEL_FILE):
    pd.DataFrame(columns=["Name","Date","CheckIn","CheckOut","Duration"]).to_excel(EXCEL_FILE, index=False)

# ==========================================
# 3. واجهة التطبيق (Application UI)
# ==========================================
class AttendanceApp:
    def __init__(self, window):
        self.window = window
        self.window.title("AI Attendance System v2.0")
        self.window.geometry("900x800")
        self.window.configure(bg=BG_COLOR)

        self.detected_name = "Unknown"
        self.cap = cv2.VideoCapture(0)
        
        # التأكد من عمل الكاميرا
        if not self.cap.isOpened():
            messagebox.showerror("خطأ", "الكاميرا لا تعمل!")
            
        self.setup_ui()
        self.update_frame()

    def setup_ui(self):
        tk.Label(self.window, text="نظام الحضور الذكي بالوجه", font=("Arial", 24, "bold"), 
                 fg=ACCENT_COLOR, bg=BG_COLOR).pack(pady=20)

        self.video_container = tk.Frame(self.window, bg=ACCENT_COLOR, bd=2)
        self.video_container.pack(pady=10)
        
        self.camera_label = tk.Label(self.video_container, bg="black")
        self.camera_label.pack(padx=2, pady=2)

        self.name_display = tk.Label(self.window, text="جاري الفحص...", font=("Arial", 18), 
                                    fg=TEXT_COLOR, bg=BG_COLOR)
        self.name_display.pack(pady=10)

        controls = tk.Frame(self.window, bg=BG_COLOR)
        controls.pack(pady=20)

        tk.Button(controls, text="تسجيل دخول", command=self.check_in_action,
                  bg=BTN_IN, fg="white", font=("Arial", 14, "bold"),
                  width=15, height=2, relief="flat", cursor="hand2").grid(row=0, column=0, padx=15)

        tk.Button(controls, text="تسجيل خروج", command=self.check_out_action,
                  bg=BTN_OUT, fg="white", font=("Arial", 14, "bold"),
                  width=15, height=2, relief="flat", cursor="hand2").grid(row=0, column=1, padx=15)

    def update_frame(self):
        ret, frame = self.cap.read()
        if ret:
            # الحل النهائي لمشكلة Unsupported image type:
            # 1. تصغير الإطار
            small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
            
            # 2. تحويل الألوان والتأكد من الصيغة 8-bit RGB
            rgb_small = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
            
            # 3. تحويل المصفوفة لـ Uint8 بشكل صريح وعمل نسخة منها لضمان استقرار الذاكرة
            rgb_small = np.array(rgb_small, dtype=np.uint8).copy()

            try:
                # الكشف عن الوجوه
                face_locations = face_recognition.face_locations(rgb_small)
                face_encodings = face_recognition.face_encodings(rgb_small, face_locations)

                current_found = "Unknown"

                for (top, right, bottom, left), encoding in zip(face_locations, face_encodings):
                    matches = face_recognition.compare_faces(known_encodings, encoding, tolerance=0.45)
                    name = "Unknown"

                    if True in matches:
                        idx = matches.index(True)
                        name = known_names[idx]
                        current_found = name

                    # رسم المربعات على الصورة الأصلية (Scale up x4)
                    top, right, bottom, left = top*4, right*4, bottom*4, left*4
                    color = (74, 222, 128) if name != "Unknown" else (250, 165, 96)
                    cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
                    cv2.putText(frame, name, (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

                self.detected_name = current_found
                self.name_display.config(text=f"الشخص المكتشف: {current_found}")

            except Exception as e:
                print(f"Error: {e}")

            # عرض الصورة في الواجهة
            img_display = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img_display = Image.fromarray(img_display)
            imgtk = ImageTk.PhotoImage(image=img_display)
            self.camera_label.imgtk = imgtk
            self.camera_label.configure(image=imgtk)

        self.window.after(10, self.update_frame)

    def check_in_action(self):
        if self.detected_name == "Unknown":
            messagebox.showerror("خطأ", "وجه غير معروف!")
            return
        
        df = pd.read_excel(EXCEL_FILE)
        now = datetime.now()
        date_s, time_s = now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S")

        if not df[(df['Name'] == self.detected_name) & (df['Date'] == date_s) & (df['CheckOut'].isna())].empty:
            messagebox.showwarning("تنبيه", "مسجل دخول بالفعل!")
            return

        df = pd.concat([df, pd.DataFrame([{"Name": self.detected_name, "Date": date_s, "CheckIn": time_s}])], ignore_index=True)
        df.to_excel(EXCEL_FILE, index=False)
        messagebox.showinfo("تم", f"تم دخول: {self.detected_name}")

    def check_out_action(self):
        if self.detected_name == "Unknown":
            messagebox.showerror("خطأ", "وجه غير معروف!")
            return

        df = pd.read_excel(EXCEL_FILE)
        now = datetime.now()
        time_s = now.strftime("%H:%M:%S")
        
        idx_list = df.index[(df['Name'] == self.detected_name) & (df['CheckOut'].isna())].tolist()
        
        if idx_list:
            last_idx = idx_list[-1]
            df.at[last_idx, 'CheckOut'] = time_s
            in_t = datetime.strptime(df.at[last_idx, 'CheckIn'], "%H:%M:%S")
            out_t = datetime.strptime(time_s, "%H:%M:%S")
            df.at[last_idx, 'Duration'] = str(out_t - in_t).split('.')[0]
            df.to_excel(EXCEL_FILE, index=False)
            messagebox.showinfo("تم", f"تم خروج: {self.detected_name}")
        else:
            messagebox.showwarning("تنبيه", "لا يوجد سجل دخول مفتوح.")

if __name__ == "__main__":
    root = tk.Tk()
    app = AttendanceApp(root)
    root.mainloop()