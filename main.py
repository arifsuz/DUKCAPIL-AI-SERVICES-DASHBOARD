"""
DUKCAPIL AI SERVICES DASHBOARD
GUI Modern dengan CustomTkinter
Terintegrasi dengan: VITS (TTS), Whisper (STT), Damo-Vilab (T2V), dan SVD (VDM)
"""

import customtkinter as ctk
import tkinter as tk
import random
import math
import time
import threading
from datetime import datetime
import os
import winsound

# --- IMPORT LIBRARY AI LOKAL ---
import torch
import sounddevice as sd
import numpy as np
from scipy.io import wavfile
from transformers import VitsModel, AutoTokenizer, pipeline
from diffusers import DiffusionPipeline, StableVideoDiffusionPipeline
from diffusers.utils import export_to_video
from PIL import Image

# ─── TEMA & KONFIGURASI ─────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

COLORS = {
    "bg_primary":    "#0A0E1A",
    "bg_secondary":  "#111827",
    "bg_card":       "#1A2235",
    "bg_card2":      "#162032",
    "accent_blue":   "#2563EB",
    "accent_cyan":   "#06B6D4",
    "accent_green":  "#10B981",
    "accent_orange": "#F59E0B",
    "accent_purple": "#8B5CF6",
    "accent_pink":   "#EC4899",
    "text_primary":  "#F1F5F9",
    "text_secondary":"#94A3B8",
    "text_dim":      "#475569",
    "border":        "#1E3A5F",
    "success":       "#22C55E",
    "warning":       "#EAB308",
    "danger":        "#EF4444",
}

def _blend_with_bg(fg_hex, alpha, bg_hex=None):
    try:
        if bg_hex is None:
            bg_hex = COLORS.get("bg_card", "#1A2235")
        fg = fg_hex.lstrip("#")
        bg = bg_hex.lstrip("#")
        if len(fg) != 6 or len(bg) != 6:
            return fg_hex
        if isinstance(alpha, str) and len(alpha) == 2:
            a = int(alpha, 16) / 255.0
        else:
            a = float(alpha)
        fr, fgc, fb = (int(fg[i:i+2], 16) for i in (0, 2, 4))
        br, bc, bb = (int(bg[i:i+2], 16) for i in (0, 2, 4))
        rr = round(fr * a + br * (1 - a))
        rg = round(fgc * a + bc * (1 - a))
        rb = round(fb * a + bb * (1 - a))
        return f"#{rr:02x}{rg:02x}{rb:02x}"
    except Exception:
        return fg_hex

# ─── CANVAS CHART HELPERS (Tetap Sama) ──────────────────────────────────────
class EQBarChart(tk.Canvas):
    def __init__(self, parent, data_labels, title="", **kwargs):
        super().__init__(parent, bg=COLORS["bg_card"], highlightthickness=0, **kwargs)
        self.data_labels = data_labels
        self.title = title
        self.n = len(data_labels)
        self.target_values = [random.uniform(0.2, 0.95) for _ in range(self.n)]
        self.current_values = [0.0] * self.n
        self._animate()

    def _animate(self):
        for i in range(self.n):
            diff = self.target_values[i] - self.current_values[i]
            if abs(diff) > 0.005: self.current_values[i] += diff * 0.12
        if random.random() < 0.04:
            idx = random.randint(0, self.n - 1)
            self.target_values[idx] = random.uniform(0.15, 0.98)
        self._draw()
        self.after(50, self._animate)

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width() or 400, self.winfo_height() or 200
        pad_l, pad_r, pad_t, pad_b = 14, 14, 30, 28
        chart_w, chart_h = w - pad_l - pad_r, h - pad_t - pad_b
        if self.title:
            self.create_text(w // 2, 12, text=self.title, fill=COLORS["text_secondary"], font=("Consolas", 9, "bold"))
        bar_w = chart_w / self.n
        glow_colors = [COLORS["accent_cyan"], COLORS["accent_blue"], COLORS["accent_green"], COLORS["accent_purple"], COLORS["accent_orange"], COLORS["accent_pink"]]
        for i, (val, label) in enumerate(zip(self.current_values, self.data_labels)):
            x0 = pad_l + i * bar_w + bar_w * 0.15
            x1 = pad_l + (i + 1) * bar_w - bar_w * 0.15
            y0, y1 = pad_t + chart_h - (chart_h * val), pad_t + chart_h
            color = glow_colors[i % len(glow_colors)]
            self.create_rectangle(x0, y0, x1, y1, fill=color, outline="")
            self.create_text((x0 + x1) / 2, h - 10, text=label[:4], fill=COLORS["text_dim"], font=("Consolas", 7))

class HistogramChart(tk.Canvas):
    def __init__(self, parent, title="", color=None, **kwargs):
        super().__init__(parent, bg=COLORS["bg_card"], highlightthickness=0, **kwargs)
        self.title = title
        self.color = color or COLORS["accent_cyan"]
        self.bins = 16
        self.values = [0] * self.bins
        self._gen_targets()
        self._animate()

    def _gen_targets(self):
        center, sigma = self.bins // 2, self.bins / 5
        base = [math.exp(-0.5 * ((i - center) / sigma) ** 2) for i in range(self.bins)]
        noise = [b * random.uniform(0.7, 1.3) for b in base]
        self.targets = [v / max(noise) for v in noise]

    def _animate(self):
        for i in range(self.bins):
            diff = self.targets[i] - self.values[i]
            if abs(diff) > 0.005: self.values[i] += diff * 0.10
        if random.random() < 0.06: self._gen_targets()
        self._draw()
        self.after(60, self._animate)

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width() or 400, self.winfo_height() or 180
        pad_l, pad_r, pad_t, pad_b = 12, 12, 28, 24
        chart_w, chart_h = w - pad_l - pad_r, h - pad_t - pad_b
        bin_w = chart_w / self.bins
        for i, val in enumerate(self.values):
            x0, x1 = pad_l + i * bin_w + 1, pad_l + (i + 1) * bin_w - 1
            y0, y1 = pad_t + chart_h - (chart_h * val), pad_t + chart_h
            self.create_rectangle(x0, y0, x1, y1, fill=self.color, outline="")

class LineSparkChart(tk.Canvas):
    def __init__(self, parent, title="", color=None, n_points=60, **kwargs):
        super().__init__(parent, bg=COLORS["bg_card"], highlightthickness=0, **kwargs)
        self.title = title
        self.color = color or COLORS["accent_green"]
        self.n = n_points
        self.data = [random.uniform(0.3, 0.7) for _ in range(n_points)]
        self._animate()

    def _animate(self):
        last = self.data[-1]
        self.data.append(max(0.05, min(0.98, last + random.uniform(-0.08, 0.08))))
        if len(self.data) > self.n: self.data.pop(0)
        self._draw()
        self.after(80, self._animate)

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width() or 400, self.winfo_height() or 120
        pad_l, pad_r, pad_t, pad_b = 10, 10, 22, 16
        chart_w, chart_h = w - pad_l - pad_r, h - pad_t - pad_b
        step = chart_w / (len(self.data) - 1)
        line_pts = []
        for i, v in enumerate(self.data):
            line_pts.extend([pad_l + i * step, pad_t + chart_h * (1 - v)])
        self.create_line(line_pts, fill=self.color, width=2, smooth=True)

# ─── MAIN APPLICATION ───────────────────────────────────────────────────────
class DukcapilDashboardApps(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("DUKCAPIL AI SERVICES DASHBOARD")
        self.geometry("1400x860")
        self.configure(fg_color=COLORS["bg_primary"])
        self._active_tab = tk.StringVar(value="TTS")
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self._build_ui()

    def _build_ui(self):
        hdr = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"], corner_radius=0, height=64)
        hdr.pack(fill="x", side="top")
        ctk.CTkLabel(hdr, text="⚙ DUKCAPIL AI PLATFORM", font=ctk.CTkFont("Courier", 20, "bold"), text_color=COLORS["accent_cyan"]).pack(side="left", padx=24, pady=16)
        
        self._clock_label = ctk.CTkLabel(hdr, text="", font=ctk.CTkFont("Courier", 12), text_color=COLORS["text_secondary"])
        self._clock_label.pack(side="right", padx=24)
        self._tick_clock()

        tab_bar = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"], corner_radius=0, height=48)
        tab_bar.pack(fill="x")

        TABS = [("🔊 TTS", "TTS", COLORS["accent_blue"]), ("🎙 STT", "STT", COLORS["accent_cyan"]), ("🎬 TEXT TO VIDEO", "T2V", COLORS["accent_purple"]), ("🌀 VIDEO DIFF", "VDM", COLORS["accent_pink"]), ("📊 ANALITIK", "STATS", COLORS["accent_green"])]
        self._tab_buttons, self._tab_frames = {}, {}
        
        body = ctk.CTkFrame(self, fg_color=COLORS["bg_primary"], corner_radius=0)
        body.pack(fill="both", expand=True)

        left_panel = ctk.CTkFrame(body, fg_color=COLORS["bg_secondary"], width=340, corner_radius=12)
        left_panel.pack(side="left", fill="y", padx=12, pady=12)
        self._build_left_panel(left_panel)

        right_panel = ctk.CTkFrame(body, fg_color=COLORS["bg_primary"], corner_radius=0)
        right_panel.pack(side="left", fill="both", expand=True, padx=6, pady=12)

        for label, key, color in TABS:
            btn = ctk.CTkButton(tab_bar, text=label, font=ctk.CTkFont("Courier", 12, "bold"), fg_color="transparent", text_color=COLORS["text_secondary"], corner_radius=0, width=160, height=48, command=lambda k=key: self._switch_tab(k))
            btn.pack(side="left")
            self._tab_buttons[key] = (btn, color)
            f = ctk.CTkFrame(right_panel, fg_color=COLORS["bg_primary"], corner_radius=0)
            self._tab_frames[key] = f

        self._build_tts_tab(self._tab_frames["TTS"])
        self._build_stt_tab(self._tab_frames["STT"])
        self._build_t2v_tab(self._tab_frames["T2V"])
        self._build_vdm_tab(self._tab_frames["VDM"])
        self._build_stats_tab(self._tab_frames["STATS"])
        self._switch_tab("TTS")

    def _switch_tab(self, key):
        self._active_tab.set(key)
        for k, f in self._tab_frames.items(): f.pack(fill="both", expand=True) if k == key else f.pack_forget()
        for k, (btn, color) in self._tab_buttons.items():
            btn.configure(text_color=color, fg_color=_blend_with_bg(color, "22")) if k == key else btn.configure(text_color=COLORS["text_secondary"], fg_color="transparent")

    def _build_left_panel(self, parent):
        ctk.CTkLabel(parent, text="◈ MONITORING REALTIME", font=ctk.CTkFont("Courier", 11, "bold"), text_color=COLORS["accent_cyan"]).pack(anchor="w", padx=14, pady=(14, 6))
        EQBarChart(parent, ["TTS", "STT", "T2V", "VDM", "OCR", "DB"], height=130).pack(fill="x", padx=10, pady=6)
        HistogramChart(parent, color=COLORS["accent_purple"], height=110).pack(fill="x", padx=10, pady=6)
        LineSparkChart(parent, color=COLORS["accent_green"], height=80).pack(fill="x", padx=10, pady=6)

    def _make_card(self, parent, title, color):
        card = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=12)
        hdr_bar = ctk.CTkFrame(card, fg_color=_blend_with_bg(color, "22"), corner_radius=0, height=32)
        hdr_bar.pack(fill="x")
        ctk.CTkLabel(hdr_bar, text=f"  {title}", font=ctk.CTkFont("Courier", 10, "bold"), text_color=color).pack(side="left", pady=6)
        return card

    def _log(self, textbox, msg):
        textbox.configure(state="normal")
        textbox.insert("end", f"[{_now()}] {msg}\n")
        textbox.see("end")

    # ── TTS TAB (VITS LOKAL) ────────────────────────────────────────────────
    def _build_tts_tab(self, parent):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="both", expand=True, pady=8)
        left = self._make_card(row, "INPUT TEKS (VITS)", COLORS["accent_blue"])
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        
        self._tts_text = ctk.CTkTextbox(left, font=ctk.CTkFont("Courier", 12), fg_color=COLORS["bg_card2"], height=120)
        self._tts_text.pack(fill="x", padx=12, pady=12)
        self._tts_text.insert("1.0", "Halo, nomor antrian A 0 1, silakan menuju loket 2.")

        btn_row = ctk.CTkFrame(left, fg_color="transparent")
        btn_row.pack(fill="x", padx=12, pady=4)
        ctk.CTkButton(btn_row, text="▶ SINTESIS (VITS)", fg_color=COLORS["accent_blue"], command=self._run_tts, width=160).pack(side="left", padx=(0, 8))
        self._tts_play_btn = ctk.CTkButton(btn_row, text="PLAY AUDIO", fg_color=COLORS["bg_card2"], command=self._play_tts_audio, state="disabled")
        self._tts_play_btn.pack(side="left")

        right = self._make_card(row, "LOG SISTEM", COLORS["accent_blue"])
        right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        self._tts_log = ctk.CTkTextbox(right, font=ctk.CTkFont("Courier", 10), fg_color=COLORS["bg_card2"])
        self._tts_log.pack(fill="both", expand=True, padx=10, pady=10)
        self._log(self._tts_log, f"Siap menggunakan VITS facebook/mms-tts-ind di {self.device}")

    def _run_tts(self):
        text = self._tts_text.get("1.0", "end").strip()
        self._log(self._tts_log, "Mengunduh/Memuat model VITS (Ini butuh waktu saat pertama kali)...")
        
        def work():
            try:
                # Lazy Load Model VITS
                tokenizer = AutoTokenizer.from_pretrained("facebook/mms-tts-ind")
                model = VitsModel.from_pretrained("facebook/mms-tts-ind").to(self.device)
                
                inputs = tokenizer(text, return_tensors="pt").to(self.device)
                with torch.no_grad():
                    output = model(**inputs).waveform
                
                # Simpan audio
                self._tts_audio_path = "output_tts.wav"
                scipy_rate = model.config.sampling_rate
                audio_np = output[0].cpu().numpy()
                wavfile.write(self._tts_audio_path, scipy_rate, audio_np)
                
                self._log(self._tts_log, f"Sintesis berhasil! Disimpan ke {self._tts_audio_path}")
                self._tts_play_btn.configure(state="normal")
            except Exception as e:
                self._log(self._tts_log, f"Error TTS: {e}")
                
        threading.Thread(target=work, daemon=True).start()

    def _play_tts_audio(self):
        try:
            winsound.PlaySound(self._tts_audio_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception:
            self._log(self._tts_log, "Gagal memutar audio.")

    # ── STT TAB (WHISPER LOKAL) ─────────────────────────────────────────────
    def _build_stt_tab(self, parent):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="both", expand=True, pady=8)
        left = self._make_card(row, "KONTROL REKAM (WHISPER)", COLORS["accent_cyan"])
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))

        self._stt_btn = ctk.CTkButton(left, text="⏺ REKAM 5 DETIK", fg_color=COLORS["accent_cyan"], command=self._run_stt)
        self._stt_btn.pack(padx=12, pady=12, anchor="w")

        right = self._make_card(row, "HASIL TRANSKRIPSI", COLORS["accent_cyan"])
        right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        self._stt_output = ctk.CTkTextbox(right, font=ctk.CTkFont("Courier", 12), fg_color=COLORS["bg_card2"])
        self._stt_output.pack(fill="both", expand=True, padx=10, pady=10)
        self._stt_output.insert("end", f"Status: Siap menggunakan openai/whisper-tiny di {self.device}\n")

    def _run_stt(self):
        self._stt_btn.configure(text="MEREKAM...", state="disabled")
        def work():
            try:
                fs = 16000
                duration = 5  # detik
                self._stt_output.insert("end", f"\n[{_now()}] Merekam suara...\n")
                recording = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='float32')
                sd.wait()
                
                self._stt_output.insert("end", f"[{_now()}] Memproses dengan Whisper...\n")
                
                # Lazy load Whisper Pipeline
                transcriber = pipeline("automatic-speech-recognition", model="openai/whisper-tiny", device=0 if self.device=="cuda" else -1)
                audio_data = recording.flatten()
                
                result = transcriber({"sampling_rate": fs, "raw": audio_data})
                self._stt_output.insert("end", f"Hasil: {result['text']}\n")
            except Exception as e:
                self._stt_output.insert("end", f"\nError STT: {e}\n")
            finally:
                self._stt_btn.configure(text="⏺ REKAM 5 DETIK", state="normal")
                
        threading.Thread(target=work, daemon=True).start()

    # ── TEXT TO VIDEO (DAMO-VILAB) ──────────────────────────────────────────
    def _build_t2v_tab(self, parent):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="both", expand=True, pady=8)
        left = self._make_card(row, "PROMPT T2V", COLORS["accent_purple"])
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))

        self._t2v_prompt = ctk.CTkTextbox(left, font=ctk.CTkFont("Courier", 11), fg_color=COLORS["bg_card2"], height=100)
        self._t2v_prompt.pack(fill="x", padx=12, pady=12)
        self._t2v_prompt.insert("1.0", "A modern government office building, highly detailed, 4k")

        ctk.CTkButton(left, text="🎬 GENERATE VIDEO", fg_color=COLORS["accent_purple"], command=self._run_t2v).pack(padx=12, anchor="w")

        right = self._make_card(row, "LOG PROSES T2V", COLORS["accent_purple"])
        right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        self._t2v_log = ctk.CTkTextbox(right, font=ctk.CTkFont("Courier", 10), fg_color=COLORS["bg_card2"])
        self._t2v_log.pack(fill="both", expand=True, padx=10, pady=10)
        self._log(self._t2v_log, "Peringatan: T2V butuh VRAM tinggi. Gunakan GPU.")

    def _run_t2v(self):
        prompt = self._t2v_prompt.get("1.0", "end").strip()
        self._log(self._t2v_log, "Mengunduh/Memuat damo-vilab T2V (Ini akan memakan RAM besar)...")
        
        def work():
            try:
                # Lazy Load T2V
                pipe = DiffusionPipeline.from_pretrained("damo-vilab/text-to-video-ms-1.7b", torch_dtype=torch.float16, variant="fp16")
                pipe = pipe.to(self.device)
                pipe.enable_model_cpu_offload() # Menghemat memori
                
                self._log(self._t2v_log, "Mulai generate frame...")
                video_frames = pipe(prompt, num_inference_steps=25).frames[0]
                
                out_path = "output_t2v.mp4"
                export_to_video(video_frames, out_path, fps=8)
                self._log(self._t2v_log, f"Selesai! Video disimpan di: {out_path}")
            except Exception as e:
                self._log(self._t2v_log, f"Error T2V: {e}\n(Pastikan GPU cukup VRAM)")
                
        threading.Thread(target=work, daemon=True).start()

    # ── VIDEO DIFFUSION (SVD) ───────────────────────────────────────────────
    def _build_vdm_tab(self, parent):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="both", expand=True, pady=8)
        left = self._make_card(row, "IMAGE TO VIDEO (SVD)", COLORS["accent_pink"])
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))

        ctk.CTkLabel(left, text="SVD mengubah gambar statis menjadi video animasi.", text_color=COLORS["text_dim"]).pack(padx=12, pady=12)
        ctk.CTkButton(left, text="🌀 JALANKAN SVD", fg_color=COLORS["accent_pink"], command=self._run_vdm).pack(padx=12, anchor="w")

        right = self._make_card(row, "LOG PROSES SVD", COLORS["accent_pink"])
        right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        self._vdm_log = ctk.CTkTextbox(right, font=ctk.CTkFont("Courier", 10), fg_color=COLORS["bg_card2"])
        self._vdm_log.pack(fill="both", expand=True, padx=10, pady=10)
        self._log(self._vdm_log, "Model: stabilityai/stable-video-diffusion-img2vid-xt")

    def _run_vdm(self):
        self._log(self._vdm_log, "Membuat gambar base (Dummy) dan memuat SVD...")
        def work():
            try:
                # Membuat gambar dummy hitam/biru tua sebagai input base SVD
                image = Image.new('RGB', (1024, 576), color = (26, 34, 53))
                
                # Lazy Load SVD
                pipe = StableVideoDiffusionPipeline.from_pretrained(
                    "stabilityai/stable-video-diffusion-img2vid-xt", torch_dtype=torch.float16, variant="fp16"
                )
                pipe.enable_model_cpu_offload()
                pipe.to(self.device)
                
                self._log(self._vdm_log, "Mulai inferensi SVD...")
                frames = pipe(image, decode_chunk_size=8, generator=torch.manual_seed(42)).frames[0]
                
                out_path = "output_svd.mp4"
                export_to_video(frames, out_path, fps=7)
                self._log(self._vdm_log, f"Selesai! Video SVD: {out_path}")
            except Exception as e:
                self._log(self._vdm_log, f"Error SVD: {e}")
                
        threading.Thread(target=work, daemon=True).start()

    # ── STATS TAB ───────────────────────────────────────────────────────────
    def _build_stats_tab(self, parent):
        grid = ctk.CTkFrame(parent, fg_color="transparent")
        grid.pack(fill="both", expand=True, pady=8)
        grid.columnconfigure((0, 1), weight=1)
        grid.rowconfigure((0, 1), weight=1)

        charts = [("EQ", ["KTP-el", "KK"], COLORS["accent_green"], 0, 0), ("HISTOGRAM", None, COLORS["accent_orange"], 0, 1)]
        for title, labels, color, r, c in charts:
            card = ctk.CTkFrame(grid, fg_color=COLORS["bg_card"], corner_radius=12)
            card.grid(row=r, column=c, padx=8, pady=8, sticky="nsew")
            ctk.CTkLabel(card, text=title, font=ctk.CTkFont("Courier", 10, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
            (EQBarChart(card, labels, height=160) if labels else HistogramChart(card, color=color, height=160)).pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _tick_clock(self):
        self._clock_label.configure(text=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        self.after(1000, self._tick_clock)

def _now(): return datetime.now().strftime("%H:%M:%S")

if __name__ == "__main__":
    app = DukcapilDashboardApps()
    app.mainloop()