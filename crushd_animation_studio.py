"""CrUsH-3d standalone image + voice scene creator.

Local GUI, optional LTX audio-to-video backend. Nothing is uploaded or billed
until the operator explicitly confirms the estimated per-job charge.
Requires the existing PyQt6/requests/Pillow environment and FFmpeg.
"""
from __future__ import annotations
import json, math, mimetypes, os, shutil, subprocess, sys, time
from pathlib import Path
from uuid import uuid4
import requests
from PIL import Image
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,
    QFileDialog,QLineEdit,QTextEdit,QComboBox,QMessageBox)
from crushd_host_animation import measure
from crushd_wardrobe import digest

API="https://api.ltx.io"
MODEL="ltx-2-3-pro"
RATES={"1280x720":.06,"1920x1080":.10}
CLOUD_RESERVE=10_000_000_000
MAX_OUTPUT=500_000_000

def check_cloud_space(path, incoming=MAX_OUTPUT):
    free=shutil.disk_usage(path).free
    if free < CLOUD_RESERVE+incoming:
        raise RuntimeError(f"Cloud animation needs 10 GB reserve plus output space; {free/1e9:.2f} GB available. No new submission if checked before upload.")
DEFAULT="Create a fresh cinematic performance of this character, preserving its exact design, proportions, costume and visual style. Natural expressive body language, gestures and facial acting in sync with the supplied audio. No extra dialogue, text or music."
def prepare(image,audio,direction,resolution):
    image,audio=Path(image).resolve(),Path(audio).resolve()
    if not image.is_file() or not audio.is_file():raise ValueError("Select both a character design and a voice recording.")
    if image.suffix.lower() not in {".png",".jpg",".jpeg",".webp"}:raise ValueError("Use PNG, JPEG or WebP.")
    if audio.suffix.lower() not in {".mp3",".wav"}:raise ValueError("Use MP3 or WAV.")
    with Image.open(image) as im:im.verify()
    if image.stat().st_size>15_000_000 or audio.stat().st_size>50_000_000:raise ValueError("Use an image under 15 MB and audio under 50 MB.")
    info=measure(audio)
    if not info["audio"] or not 2<=info["duration"]<=20:raise ValueError("LTX requires 2–20 seconds of audio for this model. Use a longer line or trim your recording.")
    if resolution not in RATES:raise ValueError("Unsupported resolution.")
    prompt=(DEFAULT+" "+direction.strip()).strip()
    if len(prompt)>5000:raise ValueError("Acting direction too long.")
    return {"id":uuid4().hex,"image":str(image),"audio":str(audio),"image_sha256":digest(image),
            "audio_sha256":digest(audio),"duration":info["duration"],"prompt":prompt,
            "model":MODEL,"resolution":resolution,
            "estimate_usd":round(math.ceil(info["duration"])*RATES[resolution],2),
            "status":"prepared_not_submitted","publication_approved":False,
            "visual_review_required":True,"external_upload_authorized":False}

def request_json(method,url,key,**kwargs):
    r=requests.request(method,url,headers={"Authorization":"Bearer "+key,**kwargs.pop("headers",{})},
                       timeout=(20,90),**kwargs)
    if not r.ok:raise RuntimeError(f"Provider returned HTTP {r.status_code}.")
    return r.json()

def upload(path,key):
    data=request_json("POST",API+"/v1/upload",key)
    url=data["upload_url"]
    if not url.startswith("https://"):raise RuntimeError("Unsafe upload URL.")
    mime=mimetypes.guess_type(path)[0]
    if not mime:raise ValueError("Unknown input format.")
    headers={"Content-Type":mime,**data["required_headers"]}
    with open(path,"rb") as f:
        response=requests.put(url,data=f,headers=headers,timeout=(20,180))
    if not response.ok:raise RuntimeError(f"Media upload returned HTTP {response.status_code}.")
    return data["storage_uri"]

def save_receipt(path,job):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(job,indent=2),encoding="utf-8")
    os.replace(tmp,path)

class RenderWorker(QThread):
    status=pyqtSignal(str)
    success=pyqtSignal(str)
    failure=pyqtSignal(str)
    def __init__(self,job,key,root):
        super().__init__();self.job=job;self.key=key;self.root=root
    def run(self):
        j=self.job;receipt=self.root/"job.json"
        try:
            if not j["external_upload_authorized"]:raise ValueError("No upload authorization.")
            check_cloud_space(self.root)
            if digest(j["image"])!=j["image_sha256"] or digest(j["audio"])!=j["audio_sha256"]:
                raise ValueError("Input changed after approval.")
            self.status.emit("Uploading approved inputs…")
            img=upload(j["image"],self.key);audio=upload(j["audio"],self.key)
            j["status"]="submitting";save_receipt(receipt,j)
            result=request_json("POST",API+"/v2/audio-to-video",self.key,
                headers={"Idempotency-Key":j["id"]},
                json={"image_uri":img,"audio_uri":audio,"prompt":j["prompt"],
                      "model":j["model"],"resolution":j["resolution"],"fps":24})
            j["provider_job_id"]=str(result["id"]);j["status"]="submitted";save_receipt(receipt,j)
            for _ in range(180):
                from urllib.parse import quote
                r=request_json("GET",API+"/v2/audio-to-video/"+quote(j["provider_job_id"],safe=""),self.key)
                s=r["status"];self.status.emit("Provider: "+s)
                if s=="failed":raise RuntimeError("Provider job failed: "+str(r.get("error",{}).get("type","unknown")))
                if s=="completed":
                    url=r["result"]["video_url"]
                    if not url.startswith("https://"):raise RuntimeError("Unsafe output URL.")
                    out=self.root/"PRIVATE_GENERATED_SCENE.mp4"
                    temp=out.with_suffix(".part")
                    with requests.get(url,stream=True,timeout=(20,120)) as response:
                        response.raise_for_status()
                        total=0
                        with temp.open("xb") as f:
                            for chunk in response.iter_content(1024*1024):
                                total+=len(chunk)
                                if total>MAX_OUTPUT:raise RuntimeError("Output exceeds 500 MB safety limit.")
                                check_cloud_space(self.root,len(chunk))
                                f.write(chunk)
                    info=measure(temp)
                    if not info["video"] or not info["audio"] or abs(info["duration"]-j["duration"])>1:
                        raise RuntimeError("Output media check failed.")
                    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(temp),"-f","null","-"],check=True,timeout=180)
                    temp.rename(out);j.update(status="technical_checks_passed_visual_review_pending",output=str(out),output_sha256=digest(out))
                    save_receipt(receipt,j);self.success.emit(str(out));return
                time.sleep(5)
            raise RuntimeError("Polling timed out; provider job may still exist. Do not resubmit blindly. Check job receipt.")
        except Exception as exc:
            j["last_stage"]=j["status"];j["status"]="review_required_after_error";j["error_type"]=type(exc).__name__
            save_receipt(receipt,j)
            # Network exceptions can contain signed URLs, so never display their raw text.
            self.failure.emit(str(exc) if isinstance(exc,(RuntimeError,ValueError)) and not isinstance(exc,requests.RequestException) else "Generation or media validation failed. Check the local job receipt before retrying.")
        finally:self.key=""

class Studio(QWidget):
    def __init__(self):
        super().__init__();self.setWindowTitle("CrUsH-3d • Animation Studio");self.resize(760,650)
        self.image="";self.audio="";self.worker=None
        layout=QVBoxLayout(self)
        heading=QLabel("CrUsH-3d  /  ANIMATION STUDIO");heading.setStyleSheet("font-size:24px;font-weight:bold;color:#d6b7ff;");layout.addWidget(heading)
        self.preview=QLabel("Choose or drop your character image here");self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter);self.preview.setMinimumHeight(220);layout.addWidget(self.preview)
        self.image_button=QPushButton("1   Add character design");self.image_button.clicked.connect(lambda:self.pick("image"));layout.addWidget(self.image_button)
        self.audio_button=QPushButton("2   Add voice recording");self.audio_button.clicked.connect(lambda:self.pick("audio"));layout.addWidget(self.audio_button)
        self.direction=QTextEdit();self.direction.setPlaceholderText("Optional: describe acting, gestures, mood, camera and scene.");self.direction.setMaximumHeight(95);layout.addWidget(self.direction)
        self.res=QComboBox();self.res.addItems(list(RATES));layout.addWidget(self.res)
        self.key=QLineEdit();self.key.setEchoMode(QLineEdit.EchoMode.Password);self.key.setPlaceholderText("LTX API key (only required for paid generation; never saved)");layout.addWidget(self.key)
        self.status=QLabel("Local setup • no credits used");self.status.setWordWrap(True);layout.addWidget(self.status)
        row=QHBoxLayout();layout.addLayout(row)
        self.save=QPushButton("Save scene job (free)");self.save.clicked.connect(lambda:self.start(False));row.addWidget(self.save)
        self.render=QPushButton("Animate • estimate & confirm");self.render.clicked.connect(lambda:self.start(True));row.addWidget(self.render)
        self.setAcceptDrops(True)
        self.setStyleSheet("QWidget{background:#14111d;color:#eee9fa;font-size:14px;} QPushButton,QLineEdit,QComboBox,QTextEdit{background:#282137;border:1px solid #61507e;border-radius:7px;padding:9px;} QPushButton:hover{background:#41325a;}")
    def set_input(self,kind,path):
        if kind=="image":
            self.image=path;pix=QPixmap(path);self.preview.setPixmap(pix.scaled(680,240,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation));self.image_button.setText("1   "+Path(path).name)
        else:self.audio=path;self.audio_button.setText("2   "+Path(path).name)
    def pick(self,kind):
        path,_=QFileDialog.getOpenFileName(self,"Choose "+kind,str(Path.home()),"Images (*.png *.jpg *.jpeg *.webp)" if kind=="image" else "Audio (*.mp3 *.wav)")
        if path:self.set_input(kind,path)
    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls() and not (self.worker and self.worker.isRunning()):event.acceptProposedAction()
    def dropEvent(self,event):
        for url in event.mimeData().urls():
            if not url.isLocalFile():continue
            p=url.toLocalFile();suffix=Path(p).suffix.lower()
            if suffix in {".png",".jpg",".jpeg",".webp"}:self.set_input("image",p)
            elif suffix in {".mp3",".wav"}:self.set_input("audio",p)
        event.acceptProposedAction()
    def start(self,paid):
        try:
            j=prepare(self.image,self.audio,self.direction.toPlainText(),self.res.currentText())
            key=self.key.text().strip() or os.environ.get("LTX_API_KEY","")
            if paid:
                check_cloud_space(Path.home())
                if not key:raise ValueError("Enter an LTX API key locally. No paid generation has started.")
                answer=QMessageBox.question(self,"Authorize one cloud generation",
                    f"Upload the selected character and recording to LTX and submit one {j['duration']:.2f}s video? Estimated cost: USD ${j['estimate_usd']:.2f} at documented rates, subject to provider billing. No automatic retries.",
                    QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
                if answer!=QMessageBox.StandardButton.Yes:return
                j["external_upload_authorized"]=True
            root=Path.home()/"Library/Application Support/CrUsH-3d/scene_jobs"/j["id"]
            root.mkdir(parents=True,exist_ok=False);save_receipt(root/"job.json",j)
            if not paid:self.status.setText("Saved locally: "+str(root/"job.json"));return
            self.render.setEnabled(False);self.save.setEnabled(False)
            self.worker=RenderWorker(j,key,root);self.worker.status.connect(self.status.setText)
            self.worker.success.connect(self.done);self.worker.failure.connect(self.status.setText)
            self.worker.finished.connect(lambda:(self.render.setEnabled(True),self.save.setEnabled(True)))
            self.worker.start()
        except Exception as exc:self.status.setText(str(exc))
    def done(self,path):
        self.status.setText("Generated • visual and audio review required. "+path)
        subprocess.run(["open",path],check=False)
    def closeEvent(self,event):
        if self.worker and self.worker.isRunning():
            self.status.setText("A generation is active; keep the app open to receive the result.");event.ignore()
        else:event.accept()

if __name__=="__main__":
    app=QApplication(sys.argv);studio=Studio();studio.show();sys.exit(app.exec())
